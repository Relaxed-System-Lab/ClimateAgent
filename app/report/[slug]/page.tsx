import { notFound } from 'next/navigation'
import { CustomMDX } from 'app/components/mdx'
import { formatDate, getBlogPosts } from 'app/report/utils'
import { baseUrl } from 'app/sitemap'
import Image from 'next/image'

// export async function generateStaticParams() {
//   let posts = getBlogPosts()

//   return posts.map((post) => ({
//     slug: post.slug,
//   }))
// }

// export function generateMetadata({ params }) {
//   let post = getBlogPosts().find((post) => post.slug === params.slug)
//   if (!post) {
//     return
//   }

//   let {
//     title,
//     publishedAt: publishedTime,
//     summary: description,
//     image,
//   } = post.metadata
//   let ogImage = image
//     ? image
//     : `${baseUrl}/og?title=${encodeURIComponent(title)}`

//   return {
//     title,
//     description,
//     openGraph: {
//       title,
//       description,
//       type: 'article',
//       publishedTime,
//       url: `${baseUrl}/blog/${post.slug}`,
//       images: [
//         {
//           url: ogImage,
//         },
//       ],
//     },
//     twitter: {
//       card: 'summary_large_image',
//       title,
//       description,
//       images: [ogImage],
//     },
//   }
// }

// export default function Blog({ params }) {
//   let post = getBlogPosts().find((post) => post.slug === params.slug)

//   if (!post) {
//     notFound()
//   }

//   return (
//     <section>
//       <script
//         type="application/ld+json"
//         suppressHydrationWarning
//         dangerouslySetInnerHTML={{
//           __html: JSON.stringify({
//             '@context': 'https://schema.org',
//             '@type': 'BlogPosting',
//             headline: post.metadata.title,
//             datePublished: post.metadata.publishedAt,
//             dateModified: post.metadata.publishedAt,
//             description: post.metadata.summary,
//             image: post.metadata.image
//               ? `${baseUrl}${post.metadata.image}`
//               : `/og?title=${encodeURIComponent(post.metadata.title)}`,
//             url: `${baseUrl}/blog/${post.slug}`,
//             author: {
//               '@type': 'Person',
//               name: 'My Portfolio',
//             },
//           }),
//         }}
//       />
//       <h1 className="title font-semibold text-2xl tracking-tighter">
//         {post.metadata.title}
//       </h1>
//       <div className="flex justify-between items-center mt-2 mb-8 text-sm">
//         <p className="text-sm text-neutral-600 dark:text-neutral-400">
//           {formatDate(post.metadata.publishedAt)}
//         </p>
//       </div>
//       <article className="prose">
//         <CustomMDX source={post.content} />
//       </article>
//     </section>
//   )
// }

export default function Page({ params }) {

  let post = getBlogPosts().find((post) => post.slug === params.slug)
  console.log(post?.metadata);

  return (
    <section>
      <h1 className="mb-8 text-2xl font-semibold tracking-tighter">
        {post?.metadata.title}
      </h1>
      <div className="mb-4 flex flex-col w-full h-[calc(100vw)] lg:h-[calc(40vw)] lg:flex-row">
        <div className="flex-none relative w-full lg:w-2/3 h-2/3 lg:h-full">
          <Image src={post?.metadata.imagePath ?? "/error.png"} alt="chart" layout="fill" />
        </div>
        <div className="flex-none w-full lg:w-1/3 pl-10 pr-10 mt-4 h-1/3 lg:h-full">
          <ul className="list-disc text-xl mb-10">
            {post?.metadata?.textContent?.map(content => (<li className="mb-4">
              {content}
            </li>))}

            {/* <li className="mb-4">
              ECCC and ECMWF generally agree on slightly below-normal AR activity in Northern CA, near-normal to slightly above-normal AR activity in Central CA, and slightly above-normal to above-normal AR activity in Southern CA during Week 2 (17-23 Mar)
            </li>
            <li>
              NCEP is forecasting below-normal AR activity in Northern CA and slightly below-normal AR activity in Central and Southern CA
            </li> */}
          </ul>
          <div className="border border-white border-solid p-2">
            {post?.metadata.summary}
          </div>
        </div>
      </div>
      {/* <p className="mb-4">
        {`I'm a Vim enthusiast and tab advocate, finding unmatched efficiency in
        Vim's keystroke commands and tabs' flexibility for personal viewing
        preferences. This extends to my support for static typing, where its
        early error detection ensures cleaner code, and my preference for dark
        mode, which eases long coding sessions by reducing eye strain.`}
      </p>
      <div className="my-8">
        <BlogPosts />
      </div> */}
    </section>
  )
}